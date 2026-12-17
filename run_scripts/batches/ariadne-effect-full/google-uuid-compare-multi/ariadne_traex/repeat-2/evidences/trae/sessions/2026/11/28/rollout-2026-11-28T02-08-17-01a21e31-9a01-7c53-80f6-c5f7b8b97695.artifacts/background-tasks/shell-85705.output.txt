// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "equal",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 0,
		},
		{
			name: "less",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			want: -1,
		},
		{
			name: "greater",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareFirstDifferingByte(t *testing.T) {
	// The first byte that differs decides the result; later byte differences
	// must not affect it. In both cases the last byte differs in the opposite
	// direction from the first differing byte (byte index 8).
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "first difference decides less",
			a:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x00, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0xff},
			b:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x01, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x00},
			want: -1,
		},
		{
			name: "first difference decides greater",
			a:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x01, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x00},
			b:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x00, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0xff},
			want: 1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareLastByte(t *testing.T) {
	// All 16 bytes participate. When the first 15 bytes are equal, the 16th
	// (last) byte decides the result.
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "last byte decides less",
			a:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x00},
			b:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x01},
			want: -1,
		},
		{
			name: "last byte decides greater",
			a:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0xff},
			b:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x00},
			want: 1,
		},
		{
			name: "all bytes equal",
			a:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x7f},
			b:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x7f},
			want: 0,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareUnsignedBytes(t *testing.T) {
	// Each byte is compared as an unsigned 8-bit value, so 0x80..0xFF are
	// greater than 0x00..0x7F, and ordering within 0x80..0xFF is numeric.
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "0x80 greater than 0x7f",
			a:    UUID{0x80},
			b:    UUID{0x7f},
			want: 1,
		},
		{
			name: "0xff greater than 0x00",
			a:    UUID{0xff},
			b:    UUID{0x00},
			want: 1,
		},
		{
			name: "0x80 less than 0xff",
			a:    UUID{0x80},
			b:    UUID{0xff},
			want: -1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareIgnoresVersionAndTimeSemantics(t *testing.T) {
	// Compare treats the 16 bytes as opaque data. A difference in the version
	// nibble (high nibble of byte 6) or in the version-1 timestamp bytes
	// (bytes 0-7) is an ordinary byte difference decided in lexicographic
	// order, not by version or time semantics.
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "version nibble v1 vs v4",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: -1,
		},
		{
			name: "version nibble v4 vs v1",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "timestamp byte difference",
			a:    UUID{0x9e, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}
