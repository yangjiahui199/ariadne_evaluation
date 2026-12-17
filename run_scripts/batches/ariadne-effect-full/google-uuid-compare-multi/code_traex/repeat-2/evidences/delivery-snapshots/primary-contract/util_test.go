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
