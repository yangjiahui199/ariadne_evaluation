// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"testing"
)

func TestCompare(t *testing.T) {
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
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 0,
		},
		{
			name: "a less than b returns -1",
			a:    MustParse("00000000-0000-0000-0000-000000000001"),
			b:    MustParse("00000000-0000-0000-0000-000000000002"),
			want: -1,
		},
		{
			name: "a greater than b returns 1",
			a:    MustParse("00000000-0000-0000-0000-000000000002"),
			b:    MustParse("00000000-0000-0000-0000-000000000001"),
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
