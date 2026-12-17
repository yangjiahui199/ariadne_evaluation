// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	testCases := []struct {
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
		{
			name: "first-byte-less",
			a:    MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: -1,
		},
		{
			name: "first-byte-greater",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
		{
			// 0x80 (128) is greater than 0x7f (127) when bytes are
			// compared as unsigned values; a signed comparison would
			// treat 0x80 as -128 and get the wrong answer.
			name: "unsigned-high-byte",
			a:    MustParse("807ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("7f7ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
		{
			name: "last-byte-unsigned",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d4ff"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47f"),
			want: 1,
		},
		{
			// a has version 1 and b has version 5, but the first byte
			// differs: raw byte order (0xf4 > 0x04) must decide, not
			// the version bits.
			name: "version-bits-ignored",
			a:    MustParse("f47ac10b-58cc-1172-8567-0e02b2c3d479"),
			b:    MustParse("047ac10b-58cc-5172-8567-0e02b2c3d479"),
			want: 1,
		},
	}

	for _, tc := range testCases {
		t.Run(tc.name, func(t *testing.T) {
			if got := Compare(tc.a, tc.b); got != tc.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tc.a, tc.b, got, tc.want)
			}
		})
	}
}
