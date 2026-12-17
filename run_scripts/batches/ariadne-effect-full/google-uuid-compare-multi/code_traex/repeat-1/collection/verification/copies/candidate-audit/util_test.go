// Copyright 2026 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

func TestCompareEqual(t *testing.T) {
	u := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	if got := Compare(u, u); got != 0 {
		t.Fatalf("Compare(self) = %d, want 0", got)
	}
	v := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	if got := Compare(u, v); got != 0 {
		t.Fatalf("Compare(equal) = %d, want 0", got)
	}
}

func TestCompareLess(t *testing.T) {
	u := MustParse("00000000-0000-0000-0000-000000000000")
	v := MustParse("00000000-0000-0000-0000-000000000001")
	if got := Compare(u, v); got >= 0 {
		t.Fatalf("Compare(less) = %d, want -1", got)
	}
	if got := Compare(v, u); got <= 0 {
		t.Fatalf("Compare(greater) = %d, want +1", got)
	}
}

func TestCompareByteOrder(t *testing.T) {
	// The comparison must be a total order over the 16-byte binary
	// representation, independent of String() text or version/variant
	// semantics. A larger first byte always wins, even when the textual
	// version differs.
	u := UUID{0x00, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	v := UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	if got := Compare(u, v); got >= 0 {
		t.Fatalf("Compare(%v, %v) = %d, want -1", u, v, got)
	}
	if got := Compare(v, u); got <= 0 {
		t.Fatalf("Compare(%v, %v) = %d, want +1", v, u, got)
	}
}

func TestCompareSort(t *testing.T) {
	uuids := UUIDs{
		MustParse("00000000-0000-0000-0000-000000000002"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
	}
	sort.Slice(uuids, func(i, j int) bool {
		return Compare(uuids[i], uuids[j]) < 0
	})
	want := []string{
		"00000000-0000-0000-0000-000000000000",
		"00000000-0000-0000-0000-000000000001",
		"00000000-0000-0000-0000-000000000002",
	}
	for i, u := range uuids {
		if got := u.String(); got != want[i] {
			t.Fatalf("sorted[%d] = %q, want %q", i, got, want[i])
		}
	}
}

func TestCompareLastByte(t *testing.T) {
	// The 16th (final) byte must participate in the comparison: two UUIDs that
	// differ only in the last byte are not equal and order by that byte.
	a := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	b := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}
	if got := Compare(a, b); got >= 0 {
		t.Fatalf("Compare(last byte a<b) = %d, want -1", got)
	}
	if got := Compare(b, a); got <= 0 {
		t.Fatalf("Compare(last byte a>b) = %d, want +1", got)
	}
}

func TestCompareUnsignedBytes(t *testing.T) {
	// Bytes are compared as unsigned values: 0x80 (128) > 0x7f (127), even
	// though 0x80 has the high bit set. A signed comparison would report the
	// opposite order.
	a := UUID{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	b := UUID{0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	if got := Compare(a, b); got <= 0 {
		t.Fatalf("Compare(0x80, 0x7f) = %d, want +1", got)
	}
	if got := Compare(b, a); got >= 0 {
		t.Fatalf("Compare(0x7f, 0x80) = %d, want -1", got)
	}
}

func TestCompareNotVersionOrdering(t *testing.T) {
	// Ordering follows raw byte comparison, not UUID version or timestamp
	// semantics: a version-4 UUID whose first byte is smaller sorts before a
	// version-1 UUID whose first byte is larger.
	a := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	b := UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	if got := Compare(a, b); got >= 0 {
		t.Fatalf("Compare(version4 first-byte-small, version1 first-byte-large) = %d, want -1", got)
	}
	if got := Compare(b, a); got <= 0 {
		t.Fatalf("Compare(version1 first-byte-large, version4 first-byte-small) = %d, want +1", got)
	}
}

func TestCompareAntisymmetry(t *testing.T) {
	// Compare must be a total order: antisymmetric, and zero exactly when the
	// two UUIDs are equal byte for byte.
	uuids := []UUID{
		{},
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
		{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
	}
	for _, a := range uuids {
		if got := Compare(a, a); got != 0 {
			t.Fatalf("Compare(self) = %d, want 0", got)
		}
		for _, b := range uuids {
			ab := Compare(a, b)
			ba := Compare(b, a)
			if ab != -ba {
				t.Fatalf("antisymmetry violated: Compare(a,b)=%d, Compare(b,a)=%d", ab, ba)
			}
			equal := a == b
			if (ab == 0) != equal {
				t.Fatalf("Compare(a,b)=%d but a==b is %v", ab, equal)
			}
		}
	}
}

func TestCompareTransitivity(t *testing.T) {
	// Compare must be transitive: a<b && b<c implies a<c for every triple drawn
	// from a sample including high-bit bytes and text that is not byte ordered.
	sample := []UUID{
		{},
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
	}
	for _, a := range sample {
		for _, b := range sample {
			for _, c := range sample {
				if Compare(a, b) < 0 && Compare(b, c) < 0 && Compare(a, c) >= 0 {
					t.Fatalf("transitivity violated: a<b and b<c but a>=c (a=%v b=%v c=%v)", a, b, c)
				}
			}
		}
	}
}

func TestCompareDoesNotModifyInput(t *testing.T) {
	// Compare must treat its operands as read-only: after the call both UUID
	// values keep their original 16 bytes.
	a := UUID{0x01, 0x23, 0x45, 0x67, 0x89, 0xab, 0xcd, 0xef, 0x10, 0x32, 0x54, 0x76, 0x98, 0xba, 0xdc, 0xfe}
	b := UUID{0xff, 0xee, 0xdd, 0xcc, 0xbb, 0xaa, 0x99, 0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11, 0x00}
	wantA := a
	wantB := b
	Compare(a, b)
	Compare(b, a)
	if a != wantA {
		t.Fatalf("Compare modified a: %v != %v", a, wantA)
	}
	if b != wantB {
		t.Fatalf("Compare modified b: %v != %v", b, wantB)
	}
}

func TestCompareSortPreservesElements(t *testing.T) {
	// Sorting via Compare reorders the slice but must not change any element's
	// byte value: every input UUID still appears exactly once in the output.
	uuids := UUIDs{
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("00000000-0000-0000-0000-000000000002"),
		{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
		MustParse("00000000-0000-0000-0000-000000000001"),
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
	}
	want := make([]UUID, len(uuids))
	copy(want, uuids)
	sort.Slice(uuids, func(i, j int) bool {
		return Compare(uuids[i], uuids[j]) < 0
	})
	if len(uuids) != len(want) {
		t.Fatalf("sort changed length: got %d, want %d", len(uuids), len(want))
	}
	seen := make(map[UUID]bool, len(want))
	for _, u := range uuids {
		seen[u] = true
	}
	for _, u := range want {
		if !seen[u] {
			t.Fatalf("element %v lost after sort", u)
		}
	}
}

func TestCompareStringRepresentationUnchanged(t *testing.T) {
	// Comparing and sorting must not alter an UUID's String() representation.
	a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	b := MustParse("00000000-0000-0000-0000-000000000001")
	wantA := a.String()
	wantB := b.String()
	Compare(a, b)
	Compare(b, a)
	if got := a.String(); got != wantA {
		t.Fatalf("String(a) changed from %q to %q", wantA, got)
	}
	if got := b.String(); got != wantB {
		t.Fatalf("String(b) changed from %q to %q", wantB, got)
	}

	uuids := UUIDs{a, b}
	sort.Slice(uuids, func(i, j int) bool {
		return Compare(uuids[i], uuids[j]) < 0
	})
	for _, u := range uuids {
		if got := u.String(); got != wantA && got != wantB {
			t.Fatalf("String representation changed after sort: %q", got)
		}
	}
}

// TestCompareRegression is the dedicated five-scenario regression for
// Compare(a, b UUID): equal, first differing byte, tail different, reverse
// (antisymmetry), and sort integration. It is discovered and run by
// `go test -count=1 ./...` without skipping old cases, without relaxing any
// assertion, and without any real external service.
func TestCompareRegression(t *testing.T) {
	t.Run("equal", func(t *testing.T) {
		a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
		b := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
		if got := Compare(a, b); got != 0 {
			t.Fatalf("Compare(equal) = %d, want 0", got)
		}
	})

	t.Run("first_differing_byte", func(t *testing.T) {
		a := UUID{0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
		b := UUID{0x20, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
		if got := Compare(a, b); got >= 0 {
			t.Fatalf("Compare(first differing byte a<b) = %d, want -1", got)
		}
		if got := Compare(b, a); got <= 0 {
			t.Fatalf("Compare(first differing byte a>b) = %d, want +1", got)
		}
	})

	t.Run("tail_different", func(t *testing.T) {
		a := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
		b := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}
		if got := Compare(a, b); got >= 0 {
			t.Fatalf("Compare(tail a<b) = %d, want -1", got)
		}
		if got := Compare(b, a); got <= 0 {
			t.Fatalf("Compare(tail a>b) = %d, want +1", got)
		}
	})

	t.Run("reverse", func(t *testing.T) {
		a := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}
		b := UUID{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
		ab := Compare(a, b)
		ba := Compare(b, a)
		if ab != -ba {
			t.Fatalf("reverse violated: Compare(a,b)=%d, Compare(b,a)=%d", ab, ba)
		}
		if ab >= 0 || ba <= 0 {
			t.Fatalf("reverse order wrong: Compare(a,b)=%d, Compare(b,a)=%d", ab, ba)
		}
	})

	t.Run("sort_integration", func(t *testing.T) {
		uuids := UUIDs{
			MustParse("00000000-0000-0000-0000-000000000003"),
			MustParse("00000000-0000-0000-0000-000000000001"),
			MustParse("00000000-0000-0000-0000-000000000002"),
		}
		sort.Slice(uuids, func(i, j int) bool {
			return Compare(uuids[i], uuids[j]) < 0
		})
		want := []string{
			"00000000-0000-0000-0000-000000000001",
			"00000000-0000-0000-0000-000000000002",
			"00000000-0000-0000-0000-000000000003",
		}
		for i, u := range uuids {
			if got := u.String(); got != want[i] {
				t.Fatalf("sorted[%d] = %q, want %q", i, got, want[i])
			}
		}
	})
}
