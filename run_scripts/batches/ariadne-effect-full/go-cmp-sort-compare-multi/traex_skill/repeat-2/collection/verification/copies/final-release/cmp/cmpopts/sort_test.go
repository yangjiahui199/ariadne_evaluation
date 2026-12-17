// Copyright 2017, The Go Authors. All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package cmpopts

import (
	"strings"
	"testing"

	"github.com/google/go-cmp/cmp"
)

// TestSortCompare is the regression suite for the "func(T, T) int" compare
// function support in SortSlices and SortMaps. It verifies that:
//   - both options accept a compare function (negative means less),
//   - both options keep accepting the legacy "func(T, T) bool" less function,
//   - SortSlices preserves the relative order of elements that compare zero,
//   - both options reject functions with an invalid signature.
func TestSortCompare(t *testing.T) {
	intCmp := func(x, y int) int { return x - y }
	boolLess := func(x, y int) bool { return x < y }

	t.Run("SortSlices", func(t *testing.T) {
		got := []int{3, 1, 4, 1, 5, 9, 2, 6}
		want := []int{1, 1, 2, 3, 4, 5, 6, 9}
		if !cmp.Equal(got, want, SortSlices(intCmp)) {
			t.Errorf("SortSlices(func(T, T) int) did not sort slices as equal")
		}
		if !cmp.Equal(got, want, SortSlices(boolLess)) {
			t.Errorf("SortSlices(func(T, T) bool) did not sort slices as equal")
		}

		// A zero result must preserve the relative order of the elements.
		byLen := func(x, y string) int { return len(x) - len(y) }
		if !cmp.Equal([]string{"bb", "aa", "c", "dd"}, []string{"c", "bb", "aa", "dd"}, SortSlices(byLen)) {
			t.Errorf("SortSlices did not preserve stable order for zero compare results")
		}

		assertPanics(t, "invalid less function", func() { SortSlices(func(x int) int { return 0 }) })
	})

	t.Run("SortMaps", func(t *testing.T) {
		got := map[int]string{3: "c", 1: "a", 2: "b"}
		want := map[int]string{2: "b", 3: "c", 1: "a"}
		if !cmp.Equal(got, want, SortMaps(intCmp)) {
			t.Errorf("SortMaps(func(T, T) int) did not sort maps as equal")
		}
		if !cmp.Equal(got, want, SortMaps(boolLess)) {
			t.Errorf("SortMaps(func(T, T) bool) did not sort maps as equal")
		}

		assertPanics(t, "invalid less function", func() { SortMaps(func(x int) int { return 0 }) })
	})
}

// assertPanics fails the test unless fn panics with a string containing want.
func assertPanics(t *testing.T, want string, fn func()) {
	t.Helper()
	defer func() {
		ex := recover()
		if ex == nil {
			t.Fatalf("expected panic containing %q, got none", want)
		}
		s, ok := ex.(string)
		if !ok || !strings.Contains(s, want) {
			t.Fatalf("panic = %v, want containing %q", ex, want)
		}
	}()
	fn()
}
