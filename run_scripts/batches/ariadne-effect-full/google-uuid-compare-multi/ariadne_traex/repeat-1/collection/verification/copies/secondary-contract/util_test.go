// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

// withByte returns a copy of base with the byte at index i set to b.
func withByte(base UUID, i int, b byte) UUID {
	base[i] = b
	return base
}

func TestCompare(t *testing.T) {
	// base is an arbitrary 16-byte reference used to isolate single-byte changes.
	base := UUID{
		0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77,
		0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,
	}

	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "equal",
			a:    base,
			b:    base,
			want: 0,
		},

		// Only the first byte differs: that byte alone decides the result.
		{
			name: "first byte less",
			a:    withByte(base, 0, 0x00),
			b:    withByte(base, 0, 0x01),
			want: -1,
		},
		{
			name: "first byte greater",
			a:    withByte(base, 0, 0x01),
			b:    withByte(base, 0, 0x00),
			want: 1,
		},

		// Only the last byte (index 15) differs: it still participates in the
		// comparison and is not ignored.
		{
			name: "last byte less",
			a:    withByte(base, 15, 0x00),
			b:    withByte(base, 15, 0x01),
			want: -1,
		},
		{
			name: "last byte greater",
			a:    withByte(base, 15, 0x01),
			b:    withByte(base, 15, 0x00),
			want: 1,
		},

		// Bytes are compared as unsigned values, so values with the high bit set
		// (0x80 and above) sort above 0x7f and below 0xff.
		{
			name: "unsigned 0x7f vs 0x80",
			a:    withByte(base, 0, 0x7f),
			b:    withByte(base, 0, 0x80),
			want: -1,
		},
		{
			name: "unsigned 0x80 vs 0x7f",
			a:    withByte(base, 0, 0x80),
			b:    withByte(base, 0, 0x7f),
			want: 1,
		},
		{
			name: "unsigned 0x00 vs 0xff",
			a:    withByte(base, 0, 0x00),
			b:    withByte(base, 0, 0xff),
			want: -1,
		},
		{
			name: "unsigned 0xff vs 0x00",
			a:    withByte(base, 0, 0xff),
			b:    withByte(base, 0, 0x00),
			want: 1,
		},

		// Compare follows raw byte order, not the UUID version bits or any
		// timestamp ordering derived from them.
		{
			name: "raw byte order not version bits",
			// a has version 4 (byte 6 = 0x40), b has version 5 (byte 6 = 0x50),
			// but a is lexicographically larger because a[0] > b[0].
			a:    UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x50, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "raw byte order not timestamp order",
			// RFC 4122 v1 stores the least-significant timestamp bits (time_low)
			// in the first four bytes, so byte order can disagree with numeric
			// timestamp order. a has a smaller timestamp but is lexicographically
			// larger because its leading bytes are 0xff.
			a:    UUID{0xff, 0xff, 0xff, 0xff, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}
