// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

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
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if rev := Compare(tt.b, tt.a); rev != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d (symmetry)", tt.b, tt.a, rev, -tt.want)
			}
		})
	}
}
