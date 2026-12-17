// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	// Listed in ascending lexicographic (byte-wise) order.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000000f"),
		MustParse("00000000-0000-0000-0000-000000000010"),
		MustParse("00000000-0000-0000-0000-000000000100"),
		MustParse("00000000-0000-0000-0000-000000010000"),
		MustParse("00000000-0000-0000-0000-000001000000"),
		MustParse("00000000-0000-0000-0000-000100000000"),
		MustParse("00000000-0000-0000-0000-010000000000"),
		MustParse("00000000-0000-0000-0001-000000000000"),
		MustParse("00000000-0000-0000-0100-000000000000"),
		MustParse("00000000-0000-0001-0000-000000000000"),
		MustParse("00000000-0000-0100-0000-000000000000"),
		MustParse("00000000-0001-0000-0000-000000000000"),
		MustParse("00000000-0100-0000-0000-000000000000"),
		MustParse("00000001-0000-0000-0000-000000000000"),
		MustParse("10000000-0000-0000-0000-000000000000"),
	}

	for i, a := range uuids {
		for j, b := range uuids {
			got := Compare(a, b)
			var want int
			switch {
			case i < j:
				want = -1
			case i > j:
				want = 1
			default:
				want = 0
			}
			if got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, want)
			}
		}
	}
}
