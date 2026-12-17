// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	// uuid returns a UUID with every byte set to fill, then the byte-index
	// overrides applied. Samples are built from raw byte values so the test
	// verifies byte-wise unsigned ordering over the full 16 bytes, not
	// canonical-string ordering or version/timestamp semantics.
	uuid := func(fill byte, overrides map[int]byte) UUID {
		var u UUID
		for i := range u {
			u[i] = fill
		}
		for i, v := range overrides {
			u[i] = v
		}
		return u
	}

	tests := []struct {
		name   string
		a, b   UUID
		wantAB int
	}{
		{
			name:   "equal",
			a:      uuid(0x00, nil),
			b:      uuid(0x00, nil),
			wantAB: 0,
		},
		{
			name:   "first_byte_a_less",
			a:      uuid(0x00, nil),
			b:      uuid(0x00, map[int]byte{0: 0x01}),
			wantAB: -1,
		},
		{
			name:   "first_byte_a_greater_unsigned",
			a:      uuid(0x00, map[int]byte{0: 0x80}),
			b:      uuid(0x00, map[int]byte{0: 0x7f}),
			wantAB: 1,
		},
		{
			name:   "middle_byte_1_a_less",
			a:      uuid(0x00, nil),
			b:      uuid(0x00, map[int]byte{1: 0x01}),
			wantAB: -1,
		},
		{
			name:   "middle_byte_7_a_greater",
			a:      uuid(0x00, map[int]byte{7: 0x01}),
			b:      uuid(0x00, nil),
			wantAB: 1,
		},
		{
			// The first difference at byte 14 decides -1 even though a's later
			// byte 15 (0xff) is greater than b's (0x00): only the first
			// differing byte determines the result.
			name:   "middle_byte_14_ignores_later_byte",
			a:      uuid(0x00, map[int]byte{15: 0xff}),
			b:      uuid(0x00, map[int]byte{14: 0x01}),
			wantAB: -1,
		},
		{
			name:   "last_byte_a_less",
			a:      uuid(0xff, map[int]byte{15: 0xfe}),
			b:      uuid(0xff, nil),
			wantAB: -1,
		},
		{
			name:   "last_byte_a_greater",
			a:      uuid(0xff, nil),
			b:      uuid(0xff, map[int]byte{15: 0xfe}),
			wantAB: 1,
		},
		{
			// The 16th byte (index 15) is compared as an unsigned value, so
			// 0x80 > 0x7f rather than the reverse a signed interpretation
			// would give.
			name:   "last_byte_unsigned_0x80_gt_0x7f",
			a:      uuid(0x00, map[int]byte{15: 0x80}),
			b:      uuid(0x00, map[int]byte{15: 0x7f}),
			wantAB: 1,
		},
		{
			// Byte 6's high nibble is the version field (0x40 = v4, 0x10 = v1).
			// The raw byte value decides the order; no version or timestamp
			// interpretation is applied.
			name:   "version_nibble_raw_order",
			a:      uuid(0x00, map[int]byte{6: 0x40}),
			b:      uuid(0x00, map[int]byte{6: 0x10}),
			wantAB: 1,
		},
		{
			// Byte 8's high bits are the variant field (0x80 = RFC 4122,
			// 0x00 = NCS). They are compared as raw bytes, not masked away.
			name:   "variant_bits_raw_order",
			a:      uuid(0x00, map[int]byte{8: 0x80}),
			b:      uuid(0x00, nil),
			wantAB: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.wantAB {
				t.Errorf("Compare(a, b) = %d, want %d", got, tt.wantAB)
			}
			if got := Compare(tt.b, tt.a); got != -tt.wantAB {
				t.Errorf("Compare(b, a) = %d, want %d", got, -tt.wantAB)
			}
		})
	}
}
