// Copyright 2017, The Go Authors. All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package cmpopts

import (
	"fmt"
	"strings"
	"testing"

	"github.com/google/go-cmp/cmp"
)

// TestSortOptionsComparisonFunctions is a regression test for the comparison
// functions accepted by SortSlices and SortMaps.
func TestSortOptionsComparisonFunctions(t *testing.T) {
	// Both options accept a func(T, T) int comparison function. The
	// comparator below returns arbitrary magnitudes (not only -1 or 1) to
	// exercise the convention that any negative value means "less than".
	compareInt := func(x, y int) int { return x - y }

	t.Run("IntCompare", func(t *testing.T) {
		x, y := []int{3, 1, 2, 0}, []int{0, 2, 1, 3}
		if !cmp.Equal(x, y, SortSlices(compareInt)) {
			t.Errorf("SortSlices with int compare: got %v, want %v", x, y)
		}
		mx, my := map[int]string{0: "a", 1: "b", 2: "c"}, map[int]string{2: "c", 0: "a", 1: "b"}
		if !cmp.Equal(mx, my, SortMaps(compareInt)) {
			t.Errorf("SortMaps with int compare: got %v, want %v", mx, my)
		}
	})

	// Both options must continue to accept a func(T, T) bool less function.
	t.Run("BoolLess", func(t *testing.T) {
		less := func(x, y int) bool { return x < y }

		x, y := []int{3, 1, 2, 0}, []int{0, 2, 1, 3}
		if !cmp.Equal(x, y, SortSlices(less)) {
			t.Errorf("SortSlices with bool less: got %v, want %v", x, y)
		}
		mx, my := map[int]string{0: "a", 1: "b", 2: "c"}, map[int]string{2: "c", 0: "a", 1: "b"}
		if !cmp.Equal(mx, my, SortMaps(less)) {
			t.Errorf("SortMaps with bool less: got %v, want %v", mx, my)
		}
	})

	// Invalid signatures must be rejected by both options.
	t.Run("InvalidSignatures", func(t *testing.T) {
		invalids := []interface{}{
			func(int) bool { return false },             // wrong arity
			func(x, y int) string { return "" },         // wrong return type
			func(x int, y string) bool { return false }, // mismatched argument types
			(func(_, _ int) bool)(nil),                  // typed nil bool function
			(func(_, _ int) int)(nil),                   // typed nil int function
		}
		for _, fnc := range []struct {
			name string
			fnc  func(interface{}) cmp.Option
		}{
			{"SortSlices", SortSlices},
			{"SortMaps", SortMaps},
		} {
			for i, fn := range invalids {
				t.Run(fmt.Sprintf("%s#%d", fnc.name, i), func(t *testing.T) {
					defer func() {
						if ex := recover(); ex == nil {
							t.Fatalf("expected panic for invalid signature")
						} else if s := fmt.Sprint(ex); !strings.Contains(s, "invalid less function") {
							t.Fatalf("panic message %q does not contain %q", s, "invalid less function")
						}
					}()
					_ = fnc.fnc(fn)
				})
			}
		}
	})
}
