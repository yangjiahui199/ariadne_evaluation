// Copyright 2026 Google Inc.  All rights reserved.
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
			name: "equal nil uuid",
			a:    UUID{},
			b:    UUID{},
			want: 0,
		},
		{
			name: "equal non-zero uuid",
			a:    MustParse("12345678-90ab-cdef-1234-567890abcdef"),
			b:    MustParse("12345678-90ab-cdef-1234-567890abcdef"),
			want: 0,
		},
		{
			name: "a less than b at first byte",
			a:    UUID{0x00},
			b:    UUID{0x01},
			want: -1,
		},
		{
			name: "a greater than b at first byte",
			a:    UUID{0x01},
			b:    UUID{0x00},
			want: 1,
		},
		{
			name: "a less than b at middle byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			want: -1,
		},
		{
			name: "a greater than b at middle byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "a less than b at last byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			want: -1,
		},
		{
			name: "a greater than b at last byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "unsigned byte comparison",
			a:    UUID{0x80},
			b:    UUID{0x7f},
			want: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d (antisymmetry)", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}
