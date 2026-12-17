// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	for _, tt := range []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal nil", Nil, Nil, 0},
		{"equal max", Max, Max, 0},
		{"equal parsed", MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), 0},
		{"nil less than max", Nil, Max, -1},
		{"max greater than nil", Max, Nil, 1},
		{"first byte less", MustParse("01000000-0000-0000-0000-000000000000"), MustParse("02000000-0000-0000-0000-000000000000"), -1},
		{"first byte greater", MustParse("02000000-0000-0000-0000-000000000000"), MustParse("01000000-0000-0000-0000-000000000000"), 1},
		{"last byte less", MustParse("00000000-0000-0000-0000-000000000001"), MustParse("00000000-0000-0000-0000-000000000002"), -1},
		{"last byte greater", MustParse("00000000-0000-0000-0000-000000000002"), MustParse("00000000-0000-0000-0000-000000000001"), 1},
	} {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}

func TestCompareFull16BytesAndBoundaries(t *testing.T) {
	// v1 and v7 UUIDs that differ only at the version nibble (byte 6).
	v1 := MustParse("00000000-0000-1000-8000-000000000000")
	v7 := MustParse("00000000-0000-7000-8000-000000000000")

	for _, tt := range []struct {
		name string
		a, b UUID
		want int
	}{
		{
			// The first differing byte decides the result, even though every
			// later byte of the smaller UUID is larger.
			name: "first differing byte decides despite larger tail",
			a:    MustParse("01ffffffffffffffffffffffffffffff"),
			b:    MustParse("02000000000000000000000000000000"),
			want: -1,
		},
		{
			// The 16th byte participates when the first 15 bytes are equal.
			name: "last byte participates with equal prefix",
			a:    MustParse("fffffffffffffffffffffffffffffffe"),
			b:    MustParse("ffffffffffffffffffffffffffffffff"),
			want: -1,
		},
		{
			// Bytes are compared as unsigned values: 0x80 > 0x7f even though
			// 0x80 has its sign bit set.
			name: "unsigned 0x80 greater than 0x7f",
			a:    MustParse("80000000000000000000000000000000"),
			b:    MustParse("7fffffffffffffffffffffffffffffff"),
			want: 1,
		},
		{
			name: "unsigned 0x80 greater than 0x01",
			a:    MustParse("80000000000000000000000000000000"),
			b:    MustParse("01000000000000000000000000000000"),
			want: 1,
		},
		{
			// The version nibble is just another byte (0x10 < 0x70), not a
			// version-number or timestamp ordering.
			name: "version nibble compared as raw byte",
			a:    v1,
			b:    v7,
			want: -1,
		},
		{
			// A v7 UUID with a smaller leading byte sorts before a v1 UUID with
			// a larger leading byte: comparison is byte order, not version.
			name: "byte order not version number",
			a:    MustParse("10000000-0000-7000-8000-000000000000"),
			b:    MustParse("20000000-0000-1000-8000-000000000000"),
			want: -1,
		},
	} {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}
