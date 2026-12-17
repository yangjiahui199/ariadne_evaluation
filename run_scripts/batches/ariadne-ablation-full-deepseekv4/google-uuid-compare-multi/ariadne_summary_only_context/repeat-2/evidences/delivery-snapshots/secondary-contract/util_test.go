// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"fmt"
	"testing"
)

func TestCompare(t *testing.T) {
	known := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{
			name: "nil uuid equals itself",
			a:    Nil,
			b:    Nil,
			want: 0,
		},
		{
			name: "known uuid equals itself",
			a:    known,
			b:    known,
			want: 0,
		},
		{
			name: "last byte distinguishes a less than b",
			a:    MustParse("00000000-0000-0000-0000-000000000001"),
			b:    MustParse("00000000-0000-0000-0000-000000000002"),
			want: -1,
		},
		{
			name: "last byte distinguishes a greater than b",
			a:    MustParse("00000000-0000-0000-0000-000000000002"),
			b:    MustParse("00000000-0000-0000-0000-000000000001"),
			want: 1,
		},
		{
			// Bytes are compared as unsigned values: 0x80 (128) sorts after
			// 0x7f (127), not before it as it would under signed comparison.
			name: "unsigned bytes 0x80 greater than 0x7f",
			a:    uuidWithByte(0, 0x80),
			b:    uuidWithByte(0, 0x7f),
			want: 1,
		},
		{
			name: "unsigned bytes 0x80 less than 0xff",
			a:    uuidWithByte(0, 0x80),
			b:    uuidWithByte(0, 0xff),
			want: -1,
		},
		{
			// The version/variant nibbles are ordinary bytes: comparison does
			// not reorder UUIDs by version number or timestamp, it only looks
			// at the first byte that differs.
			name: "version nibble compared as a byte",
			a:    MustParse("00000000-0000-1000-0000-000000000000"),
			b:    MustParse("00000000-0000-2000-0000-000000000000"),
			want: -1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got, want := Compare(tt.b, tt.a), -tt.want; got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.b, tt.a, got, want)
			}
		})
	}
}

// TestCompareBytePositions verifies that all 16 bytes take part in the
// comparison: two UUIDs that differ at only a single byte are distinguished
// regardless of that byte's position. This covers the first byte, the last
// byte and every position in between.
func TestCompareBytePositions(t *testing.T) {
	for i := 0; i < 16; i++ {
		i := i // capture for older Go loop semantics
		var a, b UUID
		a[i], b[i] = 0x01, 0x02
		t.Run(fmt.Sprintf("byte %d", i), func(t *testing.T) {
			if got := Compare(a, b); got != -1 {
				t.Errorf("Compare(%x, %x) = %d, want -1", a, b, got)
			}
			if got := Compare(b, a); got != 1 {
				t.Errorf("Compare(%x, %x) = %d, want 1", b, a, got)
			}
		})
	}
}

// TestCompareMatchesBytesCompare asserts that Compare is exactly the raw
// byte-wise ordering, so no interpretation of version, variant or timestamp
// fields can change the result.
func TestCompareMatchesBytesCompare(t *testing.T) {
	uuids := []UUID{
		Nil,
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("00000000-0000-1000-8000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for _, a := range uuids {
		for _, b := range uuids {
			if got, want := Compare(a, b), bytes.Compare(a[:], b[:]); got != want {
				t.Errorf("Compare(%s, %s) = %d, want bytes.Compare = %d", a, b, got, want)
			}
		}
	}
}

// uuidWithByte returns a UUID with every byte zero except the byte at index i.
func uuidWithByte(i int, b byte) UUID {
	var u UUID
	u[i] = b
	return u
}
