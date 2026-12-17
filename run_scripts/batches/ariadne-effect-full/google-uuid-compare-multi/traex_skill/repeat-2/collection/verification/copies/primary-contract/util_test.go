// Copyright 2024 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{
			name: "equal",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 0,
		},
		{
			name: "nil equal",
			a:    UUID{},
			b:    UUID{},
			want: 0,
		},
		{
			name: "less by last byte",
			a:    MustParse("00000000-0000-0000-0000-000000000000"),
			b:    MustParse("00000000-0000-0000-0000-000000000001"),
			want: -1,
		},
		{
			name: "greater by last byte",
			a:    MustParse("00000000-0000-0000-0000-000000000001"),
			b:    MustParse("00000000-0000-0000-0000-000000000000"),
			want: 1,
		},
		{
			name: "less by first byte",
			a:    UUID{0x7f},
			b:    UUID{0x80},
			want: -1,
		},
		{
			name: "greater by first byte",
			a:    UUID{0x80},
			b:    UUID{0x7f},
			want: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := Compare(tt.a, tt.b)
			if (got < 0) != (tt.want < 0) || (got > 0) != (tt.want > 0) {
				t.Errorf("Compare(%v, %v) = %d, want sign %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}
