// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"testing"
)

func TestCompare(t *testing.T) {
	base := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")

	cases := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal_same", base, base, 0},
		{"equal_reparsed", base, MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), 0},
		{"equal_nil", Nil, Nil, 0},
		{"less_first_byte", Nil, UUID{0x01}, -1},
		{"greater_first_byte", UUID{0x01}, Nil, 1},
		{"less_last_byte", MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d478"), base, -1},
		{"greater_last_byte", base, MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d478"), 1},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := Compare(tc.a, tc.b); got != tc.want {
				t.Fatalf("Compare(%s, %s) = %d, want %d", tc.a, tc.b, got, tc.want)
			}
		})
	}
}

func TestCompareMatchesBytesCompare(t *testing.T) {
	uuids := []UUID{
		Nil,
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		UUID{0x00, 0x01},
		UUID{0xff},
	}
	for i, a := range uuids {
		for j, b := range uuids {
			if got, want := Compare(a, b), bytes.Compare(a[:], b[:]); got != want {
				t.Fatalf("Compare(uuids[%d], uuids[%d]) = %d, want %d", i, j, got, want)
			}
		}
	}
}
