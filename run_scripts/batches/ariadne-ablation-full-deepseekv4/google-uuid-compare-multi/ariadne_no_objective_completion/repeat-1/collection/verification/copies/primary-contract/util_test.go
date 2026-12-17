// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	allFF := UUID{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	firstByteDiff := UUID{0x01} // differs from Nil only at byte[0]
	lastByteDiff := UUID{       // differs from Nil only at byte[15]
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01,
	}
	// a has a larger byte[1], but a smaller byte[0]; the first
	// differing byte must decide the result.
	firstByteDecidesA := UUID{
		0x00, 0xff, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	}
	firstByteDecidesB := UUID{
		0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	}

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal nil", Nil, Nil, 0},
		{"equal all ff", allFF, allFF, 0},
		{"nil less than ff", Nil, allFF, -1},
		{"ff greater than nil", allFF, Nil, 1},
		{"first byte differs", Nil, firstByteDiff, -1},
		{"last byte differs", Nil, lastByteDiff, -1},
		{"first differing byte decides", firstByteDecidesA, firstByteDecidesB, -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			a, b := tt.a, tt.b
			if got := Compare(a, b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", a, b, got, tt.want)
			}
			// Return value must always be one of -1, 0, +1.
			switch Compare(a, b) {
			case -1, 0, 1:
			default:
				t.Errorf("Compare(%v, %v) returned an out-of-range value", a, b)
			}
			// Symmetry: Compare(a, b) == -Compare(b, a).
			if got := Compare(b, a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", b, a, got, -tt.want)
			}
			// Pure function: arguments must not be modified.
			aCopy, bCopy := a, b
			Compare(a, b)
			if a != aCopy || b != bCopy {
				t.Errorf("Compare modified its arguments: a %v -> %v, b %v -> %v", aCopy, a, bCopy, b)
			}
		})
	}
}
