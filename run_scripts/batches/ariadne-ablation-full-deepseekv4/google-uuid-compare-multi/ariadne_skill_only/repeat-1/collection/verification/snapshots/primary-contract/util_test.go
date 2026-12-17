// Copyright 2024 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"testing"
)

func TestCompare(t *testing.T) {
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000ffff"),
		MustParse("00000000-0000-0000-0000-000000010000"),
		MustParse("00000000-0000-0000-0000-000100000000"),
		MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}

	for _, a := range uuids {
		for _, b := range uuids {
			want := bytes.Compare(a[:], b[:])
			if got := Compare(a, b); got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, want)
			}
		}
	}
}

func TestCompareSign(t *testing.T) {
	lo := MustParse("00000000-0000-0000-0000-000000000000")
	hi := MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff")

	cases := []struct {
		a, b UUID
		want int
	}{
		{lo, lo, 0},
		{hi, hi, 0},
		{lo, hi, -1},
		{hi, lo, 1},
	}
	for _, c := range cases {
		if got := Compare(c.a, c.b); got != c.want {
			t.Errorf("Compare(%s, %s) = %d, want %d", c.a, c.b, got, c.want)
		}
	}
}

func TestCompareLexicographic(t *testing.T) {
	// The first differing byte decides the order, so a higher leading byte
	// wins even when every trailing byte is smaller.
	a := MustParse("80000000-0000-0000-0000-000000000000")
	b := MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff")
	if got := Compare(a, b); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
	}
	if got := Compare(b, a); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
	}
}
