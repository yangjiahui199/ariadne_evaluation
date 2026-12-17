// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	// uuid returns a UUID with every byte set to fill, then the byte-index
	// overrides applied. Samples are built from raw byte values so the test
	// verifies byte-wise unsigned ordering, not canonical-string ordering.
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
			name:   "a_less_first_byte",
			a:      uuid(0x00, nil),
			b:      uuid(0x00, map[int]byte{0: 0x01}),
			wantAB: -1,
		},
		{
			name:   "a_greater_first_byte_unsigned",
			a:      uuid(0x00, map[int]byte{0: 0x80}),
			b:      uuid(0x00, map[int]byte{0: 0x7f}),
			wantAB: 1,
		},
		{
			name:   "a_less_last_byte",
			a:      uuid(0xff, map[int]byte{15: 0xfe}),
			b:      uuid(0xff, nil),
			wantAB: -1,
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
