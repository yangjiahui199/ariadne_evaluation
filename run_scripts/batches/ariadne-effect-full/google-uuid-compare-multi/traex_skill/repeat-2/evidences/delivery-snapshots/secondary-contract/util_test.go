// Copyright 2024 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{name: "equal", a: MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), b: MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), want: 0},
		{name: "nil equal", a: UUID{}, b: UUID{}, want: 0},
		// The first differing byte decides the result. Here a[0] < b[0],
		// so a sorts before b even though a[1] > b[1].
		{name: "first differing byte decides", a: UUID{0x00, 0xFF}, b: UUID{0x01, 0x00}, want: -1},
		// Bytes are compared as unsigned values: 0x80 is 128, not -128,
		// so it sorts after 0x7f.
		{name: "unsigned bytes", a: UUID{0x80}, b: UUID{0x7F}, want: 1},
		{name: "unsigned max byte", a: UUID{0xFF}, b: UUID{0x00}, want: 1},
		// The last byte (byte 15) participates in the comparison.
		{name: "last byte less", a: UUID{15: 0x00}, b: UUID{15: 0x01}, want: -1},
		{name: "last byte greater", a: UUID{15: 0x01}, b: UUID{15: 0x00}, want: 1},
		// Ordering is purely lexicographic over raw bytes, not the version
		// field. a has version 15 and b has version 1, but a sorts first
		// because a[0] < b[0].
		{name: "not version ordering", a: UUID{0x00, 6: 0xF0}, b: UUID{0x01, 6: 0x10}, want: -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareAntisymmetric(t *testing.T) {
	a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	b := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a")
	if got := Compare(a, b); got >= 0 {
		t.Fatalf("Compare(a, b) = %d, want negative", got)
	}
	if got := Compare(b, a); got <= 0 {
		t.Fatalf("Compare(b, a) = %d, want positive", got)
	}
}
