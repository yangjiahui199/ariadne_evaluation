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
				t.Errorf("Compare(%v, %v) = %d, want %d (symmetry)", tt.b, tt.a, rev, -tt.want)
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
				t.Errorf("Compare(%v, %v) = %d, want %d (symmetry)", tt.b, tt.a, rev, -tt.want)
			}
		})
	}
}
